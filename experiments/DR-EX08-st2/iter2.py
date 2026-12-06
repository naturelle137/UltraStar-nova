# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""DR-EX08 iteration 2 harness (WP-M2-24): disposable (ADR-0022). DS-DEV only (M1-R5).

Run with the tools environment through the corpus wrapper, from the repository root:
  iter2.py selftest --venv V          synthetic audio only; no corpus needed
  iter2.py run RUN --venv V           per song and stem source: f0 estimators x segmentations
  iter2.py report RUN                 aggregate JSON on stdout (lyric-free, no song ids)
--venv: environment of requirements-f0.txt. Stems are those of the DR-EX07 run, syllable onsets
those of the DR-EX09 run (cues). Generated notes and per-song rows stay under USN_WORK_DIR.
Rules: README.md, section "Iteration 2".
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import st2
from usn import contour, fixtures, metrics, rcsim, stats
from usn.paths import resolve

HERE = Path(__file__).resolve().parent
SYL_RUN = "st3a-l1"
SOURCES = ("spleeter", "htdemucs", "umxhq")  # primary; the others are eval-only upper references
ESTIMATORS = ("pyin", "praat", "harvest", "swiftf0")
EVAL_ONLY = ("swiftf0", "htdemucs", "umxhq")
CUES = ("", "+med", "+onset", "+dip", "+syl", "=syl")  # segmentations (primary source only)
REF = "spleeter/pyin"  # variant `voiced` of st2-l1
MED_FRAMES = 9  # running f0 median, about 105 ms
DIP_FRAMES, DIP_RATIO = 3, 0.5
SR, HOP = contour.PARAMS["sample_rate"], contour.PARAMS["hop_length"]
MIN_NOTE_S = contour.PARAMS["min_note_s"]
# paired metrics: (key, statistic of the per-song differences, sign of an improvement)
PAIRED = (
    ("match", stats.mean, 1),
    ("onset_f", stats.mean, 1),
    ("median_abs_onset_ms", statistics.median, -1),
    ("abs_gap_error_ms", statistics.median, -1),
)


def midi_of(f0: np.ndarray, voiced: np.ndarray) -> np.ndarray:
    ok = voiced & np.isfinite(f0) & (f0 > 0)
    return np.where(ok, 69 + 12 * np.log2(np.where(ok, f0, 440.0) / 440.0), np.nan)


def smooth(f0: np.ndarray, voiced: np.ndarray, width: int = MED_FRAMES) -> np.ndarray:
    """Running median of f0 inside every voiced run (never across unvoiced frames)."""
    out, h, i, n = f0.copy(), width // 2, 0, len(f0)
    while i < n:
        if not voiced[i]:
            i += 1
            continue
        j = i
        while j < n and voiced[j]:
            j += 1
        for k in range(i, j):
            out[k] = np.median(f0[max(i, k - h) : min(j, k + h + 1)])
        i = j
    return out


def split_at(notes: list[dict], t: np.ndarray, midi: np.ndarray, cuts) -> list[dict]:
    """Split notes at cue times; every part lasts at least MIN_NOTE_S. Part pitch = median of
    its voiced frames. A note without a usable cue stays unchanged."""
    out, cuts = [], sorted(cuts)
    for n in notes:
        bounds = [n["onset_s"]]
        for c in cuts:
            if c - bounds[-1] >= MIN_NOTE_S and n["offset_s"] - c >= MIN_NOTE_S:
                bounds.append(c)
        if len(bounds) == 1:
            out.append(n)
            continue
        for a, b in zip(bounds, [*bounds[1:], n["offset_s"]], strict=True):
            m = midi[(t >= a) & (t < b)]
            m = m[np.isfinite(m)]
            pitch = int(round(float(np.median(m)))) if len(m) else n["pitch"]
            out.append({"onset_s": a, "offset_s": b, "pitch": pitch})
    return out


def syllable_notes(t: np.ndarray, midi: np.ndarray, onsets: list[float]) -> list[dict]:
    """One note per syllable onset: from the onset to the last voiced frame before the next one;
    a syllable without a voiced frame yields no note."""
    out, hop_s = [], HOP / SR
    onsets = sorted(set(onsets))
    for a, b in zip(onsets, [*onsets[1:], np.inf], strict=True):
        sel = (t >= a) & (t < b) & np.isfinite(midi)
        if sel.any():
            end = min(float(t[sel][-1]) + hop_s, b)
            out.append({"onset_s": a, "offset_s": end, "pitch": int(round(np.median(midi[sel])))})
    return out


def dip_cuts(notes: list[dict], t: np.ndarray, rms: np.ndarray) -> list[float]:
    """Energy dips inside a note: a local RMS minimum (+-DIP_FRAMES) below DIP_RATIO times the
    smaller of the maxima before and after it in the same note."""
    cuts = []
    for n in notes:
        idx = np.flatnonzero((t[: len(rms)] >= n["onset_s"]) & (t[: len(rms)] < n["offset_s"]))
        for k in idx[1:-1]:
            near = rms[max(k - DIP_FRAMES, 0) : k + DIP_FRAMES + 1]
            side = min(rms[idx[0] : k].max(), rms[k + 1 : idx[-1] + 1].max())
            if rms[k] <= near.min() and rms[k] < DIP_RATIO * side:
                cuts.append(float(t[k]))
    return cuts


def run_contour(wav: Path, arrays: tuple) -> dict:
    """usn.contour note formation on a given (f0, voiced, confidence) in place of pYIN."""
    pyin = contour.librosa.pyin
    contour.librosa.pyin = lambda *a, **k: arrays
    try:
        return contour.contour(wav)
    finally:
        contour.librosa.pyin = pyin


def transcribe(wav: Path, venv: Path, tmp: Path, cues: tuple, syllables: list | None) -> dict:
    """All estimators on one signal: {estimator: {"notes": {cue: notes}, "arrays": ...}}."""
    lr = contour.librosa
    y, _ = lr.load(wav, sr=SR, mono=True)
    n = 1 + len(y) // HOP
    f0, voiced, prob = lr.pyin(
        y, fmin=contour.PARAMS["fmin_hz"], fmax=contour.PARAMS["fmax_hz"], sr=SR,
        frame_length=contour.PARAMS["frame_length"], hop_length=HOP, fill_na=None,
    )  # fmt: skip
    arrays = {"pyin": (f0, voiced, prob)}
    np.save(tmp / "y22.npy", y)
    np.save(tmp / "y16.npy", lr.resample(y, orig_sr=SR, target_sr=16000))
    job = {"y22": str(tmp / "y22.npy"), "y16": str(tmp / "y16.npy"), "n": n,
           "out": str(tmp / "f0.npz")}  # fmt: skip
    p = subprocess.run(
        [str(venv / "bin/python"), str(HERE / "f0_worker.py")],
        input=json.dumps(job), text=True, check=False, capture_output=True,
        env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"},
    )  # fmt: skip
    if p.returncode:  # stderr may name files: terminal only, never committed
        raise RuntimeError(p.stderr[-2000:])
    with np.load(tmp / "f0.npz") as z:
        for e in ESTIMATORS[1:]:
            arrays[e] = (z[f"{e}_f0"], z[f"{e}_voiced"], z[f"{e}_conf"])
    onsets = rms = None
    if cues != ("",):
        onsets = lr.onset.onset_detect(y=y, sr=SR, hop_length=HOP, units="time")
        rms = lr.feature.rms(y=y, frame_length=1024, hop_length=HOP)[0]
    out = {}
    for e, (f0, voiced, prob) in arrays.items():
        res = run_contour(wav, (f0, voiced, prob))
        frames = res["frames"]
        t = np.array([x["t_s"] for x in frames])
        ok = np.array([x["voiced"] for x in frames])
        f0, voiced = np.asarray(f0, float)[: len(t)], np.asarray(voiced, bool)[: len(t)]
        midi = midi_of(f0, ok)
        base = [{k: x[k] for k in ("onset_s", "offset_s", "pitch")} for x in res["notes"]]
        notes = {"": base}
        if "+med" in cues:
            med = run_contour(wav, (smooth(f0, voiced), voiced, np.asarray(prob)[: len(t)]))
            notes["+med"] = [{k: x[k] for k in ("onset_s", "offset_s", "pitch")}
                             for x in med["notes"]]  # fmt: skip
        if "+onset" in cues:
            notes["+onset"] = split_at(base, t, midi, [float(x) for x in onsets])
        if "+dip" in cues:
            notes["+dip"] = split_at(base, t, midi, dip_cuts(base, t, rms))
        if "+syl" in cues:  # no syllable cue for a song: notes unchanged
            notes["+syl"] = split_at(base, t, midi, syllables) if syllables else base
        if "=syl" in cues:
            notes["=syl"] = syllable_notes(t, midi, syllables) if syllables else base
        out[e] = {"notes": notes, "t": t, "f0": f0, "ok": ok}
    return out


def syllable_onsets() -> dict:
    """Song id -> ST3-A syllable onsets on the Spleeter stem (known lyrics, timing stripped)."""
    rows = (resolve("USN_WORK_DIR") / "runs" / SYL_RUN / "results.jsonl").read_text()
    out = {}
    for line in rows.splitlines():
        r = json.loads(line)
        m = r.get("methods", {}).get("ctc/spleeter")
        if m:
            out[r["id"]] = [x for x in m["onsets"] if x is not None]
    return out


def process(job: tuple) -> dict:
    rec, scratch, venv, syllables = job
    ref, _ = st2.reference(rec)
    out: dict = {"id": rec["id"], "syllable_cue": bool(syllables), "sources": {}}
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        tmp = Path(tmp)
        for source in SOURCES:
            wav = tmp / f"{source}.wav"
            st2.to_wav(st2.audio_path(rec, source), wav)
            res = transcribe(wav, venv, tmp, CUES if source == "spleeter" else ("",), syllables)
            row: dict = {}
            for e, r in res.items():
                diag = st2.contour_diag(ref, r["t"], r["f0"], r["ok"])
                if e in ("praat", "harvest"):  # no estimate on unvoiced frames
                    diag["raw"] = None
                row[e] = {"notes": r["notes"], "contour": diag}
            out["sources"][source] = row
    return out


def cmd_run(a) -> None:
    resolve("USN_CORPUS_DIR")
    rdir = st2.run_dir(a.run, sys.argv)
    chosen, _ = st2.songs()
    chosen = chosen[: a.limit] if a.limit else chosen
    cues = syllable_onsets()
    todo = [r for r in chosen if not (rdir / "songs" / f"{r['id']}.json").exists()]
    os.environ["OMP_NUM_THREADS"] = os.environ["OPENBLAS_NUM_THREADS"] = "2"
    for i in range(0, len(todo), a.workers):
        # The pool must end inside the host lock: forked workers inherit the lock descriptor.
        with rcsim.host_lock(6 * 3600, poll_s=0.05), ProcessPoolExecutor(a.workers) as ex:
            jobs = [(r, rdir, a.venv, cues.get(r["id"])) for r in todo[i : i + a.workers]]
            for out in ex.map(process, jobs):
                path = rdir / "songs" / f"{out['id']}.json"
                path.with_suffix(".tmp").write_text(json.dumps(out))
                path.with_suffix(".tmp").rename(path)
        print(min(i + a.workers, len(todo)), "/", len(todo), flush=True)
        time.sleep(3)  # let a waiting job take the lock


def paired(a: dict, b: dict, stat, sign: int) -> dict:
    """Per-song differences a - b over songs defined in both; bootstrap CI of `stat`.
    `improves` / `worsens`: the whole 95 % CI lies on that side of zero."""
    d = [a[i] - b[i] for i in sorted(a) if a[i] is not None and b.get(i) is not None]
    ci = stats.bootstrap([[x] for x in d], stat, st2.SEED)
    lo, hi = sorted((sign * ci["lower"], sign * ci["upper"]))
    return {"n": len(d), "statistic": stat.__name__, "value": stat(d),
            "ci95": [ci["lower"], ci["upper"]], "songs_better": sum(sign * x > 0 for x in d),
            "improves": lo > 0, "worsens": hi < 0}  # fmt: skip


def cmd_report(a) -> None:
    rdir = resolve("USN_WORK_DIR") / "runs" / a.run
    chosen, info = st2.songs()
    chosen = chosen[: a.limit] if a.limit else chosen
    refs = {r["id"]: st2.reference(r)[0] for r in chosen}
    rows = {r["id"]: json.loads((rdir / "songs" / f"{r['id']}.json").read_text()) for r in chosen}
    keys = [
        (s, e, c) for s in SOURCES for e in ESTIMATORS for c in (CUES if s == "spleeter" else ("",))
    ]
    out: dict = {
        "sample": info | {"songs": len(chosen),
                          "songs_with_syllable_cue": sum(r["syllable_cue"] for r in rows.values())},
        "run": json.loads((rdir / "manifest.json").read_text()), "seed_paired": st2.SEED,
        "reference_variant": REF, "chains": {}, "paired_vs_reference": {},
    }  # fmt: skip
    per: dict = {}
    for s, e, c in keys:
        key = f"{s}/{e}{c}"
        songs = [{"id": i, "ref": refs[i], "gen": rows[i]["sources"][s][e]["notes"][c]}
                 for i in rows]  # fmt: skip
        k2, k3 = metrics.sp_k2(songs), metrics.sp_k3(songs)
        per[key] = {i: k2["per_song"][i] | k3["per_song"][i] for i in rows}
        col = lambda m, key=key: [p[m] for p in per[key].values()]  # noqa: E731
        chain = {"eval_only": s in EVAL_ONLY or e in EVAL_ONLY or "syl" in c,
                 "stamp_k2": k2["stamp"], "stamp_k3": k3["stamp"]}  # fmt: skip
        for m in ("match", "exact", "octave_error", "match_after_offset"):
            chain[f"k2.{m}"] = k2["macro"][m]
        for m, v in k3["median_over_songs"].items():
            chain[f"k3.median_over_songs.{m}"] = v
        for m in ("onset_f", "onset_precision", "onset_recall"):
            chain[f"k3.{m}"] = st2.agg(col(m))
        chain["notes_gen_over_ref"] = st2.agg(
            [p["n_gen"] / p["n_ref"] if p["n_ref"] else None for p in per[key].values()]
        )
        out["chains"][key] = chain
    for key in per:
        if key != REF:
            out["paired_vs_reference"][key] = {
                m: paired({i: per[key][i][m] for i in rows}, {i: per[REF][i][m] for i in rows},
                          stat, sign)
                for m, stat, sign in PAIRED}  # fmt: skip
    out["contour_diag"] = {}
    for s in SOURCES:
        for e in ESTIMATORS:
            diag = {i: rows[i]["sources"][s][e]["contour"] for i in rows}
            cell = {m: st2.agg([d[m] for d in diag.values()]) if e in ("pyin", "swiftf0")
                    or m != "raw" else None for m in ("voiced", "match", "raw")}  # fmt: skip
            if f"{s}/{e}" != REF:
                cell["paired_match_vs_reference"] = paired(
                    {i: diag[i]["match"] for i in rows},
                    {i: rows[i]["sources"]["spleeter"]["pyin"]["contour"]["match"] for i in rows},
                    stats.mean, 1)  # fmt: skip
            out["contour_diag"][f"{s}/{e}"] = cell
    shown = [f"spleeter/{e}" for e in ESTIMATORS]
    out["strata"] = {}
    for d in chosen[0]["strata"]:
        for label in sorted({r["strata"][d] for r in chosen}):
            ids = [r["id"] for r in chosen if r["strata"][d] == label]
            out["strata"][f"{d}={label}"] = {"n": len(ids)} | {
                k: {m: st2.agg([per[k][i][m] for i in ids])["mean"] for m in ("match", "onset_f")}
                for k in shown
            }
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


def cmd_selftest(a) -> None:
    """Known answers on synthetic audio: estimators, cue splitting, syllable notes."""
    sr = fixtures.SAMPLE_RATE
    truth = [(0.3, 0.9, 57), (1.1, 1.7, 64)]
    buf = [0.0] * int(2.1 * sr)
    for t0, t1, midi in truth:
        fixtures._add_note(
            buf, int(t0 * sr), int(t1 * sr), 440 * 2 ** ((midi - 69) / 12), (1, 2, 3), 0.0
        )
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "v.wav"
        fixtures._write_wav(wav, fixtures._pcm_bytes(buf))
        res = transcribe(wav, a.venv, Path(tmp), CUES, [0.3, 0.6, 1.1])
    for e, r in res.items():
        got = [n["pitch"] for n in r["notes"][""]]
        print(e, got, [round(n["onset_s"], 2) for n in r["notes"][""]])
        assert got[0] == 57 and set(got) == {57, 64}, e
        assert {n["pitch"] for n in r["notes"]["+med"]} == {57, 64}, e
        assert len(r["notes"]["+syl"]) == len(got) + 1, e  # the cue at 0.6 s splits note one
        assert [n["onset_s"] for n in r["notes"]["=syl"]] == [0.3, 0.6, 1.1], e
        assert [n["pitch"] for n in r["notes"]["=syl"]] == [57, 57, 64], e
    t = np.arange(100) * 0.01
    rms = np.where(np.abs(t - 0.5) < 0.015, 0.1, 1.0)
    note = [{"onset_s": 0.0, "offset_s": 1.0, "pitch": 60}]
    cuts = dip_cuts(note, t, rms)
    assert cuts and all(abs(c - 0.5) < 0.02 for c in cuts), cuts
    assert len(split_at(note, t, np.full(100, 60.0), cuts)) == 2
    assert split_at(note, t, np.full(100, 60.0), [0.01, 0.99]) == note
    print("selftest ok")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(required=True)
    for name, f in (("selftest", cmd_selftest), ("run", cmd_run), ("report", cmd_report)):
        p = sub.add_parser(name)
        p.set_defaults(f=f)
        if name != "selftest":
            p.add_argument("run")
            p.add_argument("--limit", type=int, default=0, help="smoke test only")
        if name != "report":
            p.add_argument("--venv", type=Path, required=True)
    sub.choices["run"].add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
