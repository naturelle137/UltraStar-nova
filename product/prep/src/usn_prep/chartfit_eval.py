# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""#826: the fit check of `usn_prep.chartfit` on the 7 DS-DEV reference charts (KPI-G40).

Run through with-corpus:
    python -m usn_prep.chartfit_eval prepare   # stem pitch of the 7 songs -> USN_WORK_DIR/chartfit
    python -m usn_prep.chartfit_eval eval      # perturbed charts, mismatched pairs -> aggregates

Only DS-DEV songs are read (the ids below are checked against the split: never a DS-HO song).
The pitch tracks hold the vocal stem of a song and stay under USN_WORK_DIR; the output holds
aggregates and song numbers only (no title, no text).
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from usn import codec, corpus
from usn.paths import resolve

from usn_prep import chartfit

# DS-DEV songs that have a plain copy in dev-songs/ (data README); numbered in this order.
REFERENCE = (
    "82482d87fbf53ec7423aec7062a74eb7e4f0fdb9a3540d09be51848ac16764ad",
    "9c3b4dd435e78a8a5c2b94b2a584324374efeafa84d89e4346fd38813ffae228",
    "9cab2d1b85290a0b58a972c965caab859920c270759009c17a30e87fb653e69a",
    "2c2eb37c874cf3fb0dd039dcaf4ccbc71ceb44ecfdb01ae82802c20d53f3492a",
    "eafdb61b95540cdad8eee5d277a08647d7a0fa45ccbe96a54b63e3ba0f3943d8",
    "a7a4b59f4c64ba326102e839bb4d676a65c7bbd7536f1f8fbd00f6afb7f03c00",
    "8a016a79c38830554bdf31028ee43c458e9472d6ff81eac9ad237959a052f9a6",
)
OFFSETS_S = (-5.0, -3.5, -2.0, -1.0, -0.5, 0.5, 1.0, 2.0, 3.5, 5.0)
TEMPO_ERRORS = (-0.02, -0.01, 0.01, 0.02)
SPLIT = Path(__file__).resolve().parents[4] / "docs/evidence/splits/split-v2.json"
GAP_TOL_S = 0.030


def _records():
    wd = resolve("USN_WORK_DIR")
    records, _digest = corpus.load_manifest(wd / "manifests/corpus-v2.jsonl")
    split = json.loads(SPLIT.read_text())
    ho = set(split["ho_ids"])
    ids = [i for i in REFERENCE]
    if set(ids) - set(split["dev_ids"]) or set(ids) & ho:
        raise SystemExit("reference song outside DS-DEV")
    by_id = {r["id"]: r for r in records}
    return wd, resolve("USN_CORPUS_DIR"), [by_id[i] for i in ids]


def prepare() -> None:
    """The pitch track of the vocal stem of each reference song, as the worker computes it."""
    from usn import contour

    from usn_prep import models, worker

    wd, root, recs = _records()
    out = wd / "chartfit"
    out.mkdir(exist_ok=True)
    (wd / "tmp").mkdir(exist_ok=True)
    for n, r in enumerate(recs, 1):
        f = out / f"{r['id'][:12]}.npz"
        if f.exists():
            continue
        with tempfile.TemporaryDirectory(dir=wd / "tmp") as t:
            wav = Path(t) / "in.wav"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-nostdin", "-i", str(root / r["audio"]), "-map",
                 "0:a:0", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", str(wav)],
                check=True,
            )  # fmt: skip
            x, rate = worker.read_wav(wav)
            voc, _ins, sep = worker.separate(x, rate, models.model_dir(None), 4)
            if sep["method"] != "spleeter-2stems-onnx":
                raise SystemExit(f"separation fallback: {sep}")
            stem = Path(t) / "v.wav"
            worker.write_mono(stem, voc.mean(axis=1), rate)
            res = contour.contour(stem)
        fr = res["frames"]
        env, env_hop = chartfit.onset_envelope(voc.mean(axis=1), rate)
        np.savez(
            f,
            env=env,
            env_hop=env_hop,
            t=np.array([q["t_s"] for q in fr]),
            f0=np.array([np.nan if q["f0_hz"] is None else q["f0_hz"] for q in fr]),
            duration=x.shape[0] / rate,
        )
        print("prepared", n, flush=True)


def load_tracks():
    wd, root, recs = _records()
    tracks, models = [], []
    for r in recs:
        z = np.load(wd / "chartfit" / f"{r['id'][:12]}.npz")
        tracks.append(
            chartfit.Track.from_frames(
                z["t"], z["f0"], float(z["duration"]), z["env"], float(z["env_hop"])
            )
        )
        models.append(codec.parse((root / r["txt"]).read_bytes()).model)
    return tracks, models


def moved(model: dict, offset_s: float = 0.0, scale: float = 1.0) -> dict:
    """The chart as made for audio that is `offset_s` later and `scale` times as slow."""
    fit = {"m": offset_s, "s": scale, "pivot": 0.0}
    return chartfit.refit(model, fit, Path("/nonexistent/x.mp3"), None, 1e6)


def part_moved(model: dict, from_s: float, offset_s: float) -> dict:
    """A chart whose second part is shifted (another version: an added or cut part)."""
    m = chartfit.refit(model, {"m": 0.0, "s": 1.0, "pivot": 0.0}, Path("/x/y.mp3"), None, 1e6)
    beat_s = m["timing"]["beat_s"]
    db = round(offset_s / beat_s)
    for line in m["voices"][0]["lines"]:
        for n in line["notes"]:
            if n["start_s"] >= from_s:
                n["start_beat"] += db
                n["start_s"] = round(m["timing"]["gap_s"] + n["start_beat"] * beat_s, 6)
    return m


def transposed(model: dict, semitones: int) -> dict:
    m = moved(model)
    for line in m["voices"][0]["lines"]:
        for n in line["notes"]:
            n["pitch"] += semitones
    return m


def verdict(track, model) -> dict:
    return chartfit.check(track, chartfit.Chart.from_model(model))


def first_error_s(ref: dict, fitted: dict) -> float:
    """Where the first note of the fitted chart starts, minus where the reference starts it: the
    error of the refitted `#GAP` (a `#GAP` that was clamped to 0 has its beats moved, not lost)."""
    first = lambda m: m["voices"][0]["lines"][0]["notes"][0]["start_s"]  # noqa: E731
    return first(fitted) - first(ref)


def timing_error_s(ref: dict, fitted: dict) -> float:
    """Largest difference between the timing of the same note in the reference chart and in the
    fitted chart (the chart's own notes are the same, only #GAP/#BPM differ)."""
    err = 0.0
    ref_t = [n["start_s"] for line in ref["voices"][0]["lines"] for n in line["notes"]]
    fit_t = [n["start_s"] for line in fitted["voices"][0]["lines"] for n in line["notes"]]
    for x, y in zip(ref_t, fit_t, strict=True):
        err = max(err, abs(x - y))
    return err


def evaluate(only_fit: bool = False) -> dict:
    tracks, models = load_tracks()
    rep: dict = {"thresholds": {k: getattr(chartfit, k) for k in dir(chartfit)
                                if k.startswith(("MIN_", "PITCH_", "ONSET_", "SECTION_"))},
                 "songs": []}  # fmt: skip
    for i, (tr, md) in enumerate(zip(tracks, models, strict=True), 1):
        row: dict = {"song": i, "exact": {}, "offsets": [], "tempo": []}
        v = verdict(tr, md)
        row["exact"] = {k: v[k] for k in ("pitch_agreement", "onset_agreement", "section_share",
                                         "accepted")}  # fmt: skip
        for off in OFFSETS_S:
            v = verdict(tr, moved(md, off))
            fitted = chartfit.refit(moved(md, off), v, Path("/x/y.mp3"), None, tr.duration)
            row["offsets"].append({
                "offset_s": off, "accepted": v["accepted"], "reason": v.get("reason"),
                "pitch": round(v["pitch_agreement"], 3), "onset": round(v["onset_agreement"], 3),
                "section": round(v["section_share"], 3),
                "timing_err_s": round(timing_error_s(md, fitted), 4),
                "gap_err_s": round(first_error_s(md, fitted), 4),
            })  # fmt: skip
        for k, off in zip(TEMPO_ERRORS, (1.5, -2.5, 3.0, -0.8), strict=True):
            mv = moved(md, off, 1.0 + k)
            v = verdict(tr, mv)
            fitted = chartfit.refit(mv, v, Path("/x/y.mp3"), None, tr.duration)
            row["tempo"].append({
                "tempo_error": k, "offset_s": off, "accepted": v["accepted"],
                "reason": v.get("reason"), "pitch": round(v["pitch_agreement"], 3),
                "onset": round(v["onset_agreement"], 3), "section": round(v["section_share"], 3),
                "timing_err_s": round(timing_error_s(md, fitted), 4),
                "gap_err_s": round(first_error_s(md, fitted), 4),
            })  # fmt: skip
        v = verdict(tr, transposed(md, 12))
        row["octave"] = {"accepted": v["accepted"], "pitch": round(v["pitch_agreement"], 3)}
        rep["songs"].append(row)
        print(json.dumps(row), flush=True)
    rep["mismatch"] = []
    rep["versions"] = []
    if only_fit:
        return rep
    for i, tr in enumerate(tracks, 1):
        for j, md in enumerate(models, 1):
            if i == j:
                continue
            v = verdict(tr, md)
            rep["mismatch"].append({
                "audio": i, "chart": j, "accepted": v["accepted"], "reason": v.get("reason"),
                "pitch": round(v["pitch_agreement"], 3), "onset": round(v["onset_agreement"], 3),
                "section": round(v["section_share"], 3)})  # fmt: skip
    for i, (tr, md) in enumerate(zip(tracks, models, strict=True), 1):
        end = md["voices"][0]["lines"][-1]["notes"][-1]["start_s"]
        cases = {
            "part_shifted_8s": part_moved(md, 0.45 * end, 8.0),
            "part_shifted_2s": part_moved(md, 0.45 * end, 2.0),
            "tempo_plus_8pct": moved(md, 0.0, 1.08),
            "tempo_minus_8pct": moved(md, 0.0, 0.92),
        }
        for name, m in cases.items():
            v = verdict(tr, m)
            rep["versions"].append({
                "audio": i, "case": name, "accepted": v["accepted"], "reason": v.get("reason"),
                "pitch": round(v["pitch_agreement"], 3), "onset": round(v["onset_agreement"], 3),
                "section": round(v["section_share"], 3)})  # fmt: skip
    return rep


def summary(rep: dict) -> dict:
    songs = rep["songs"]

    def cases(s):
        return s["offsets"] + s["tempo"]

    ok = [
        s
        for s in songs
        if all(c["accepted"] and abs(c["gap_err_s"]) <= GAP_TOL_S for c in cases(s))
    ]
    worst = [max(abs(c["gap_err_s"]) for c in cases(s) if c["accepted"]) for s in songs]
    return {
        "songs_accepted_in_every_case_with_gap_within_30ms": f"{len(ok)} of {len(songs)}",
        "worst_gap_error_ms_per_song": [round(1000 * w) for w in worst],
        "offset_cases_accepted": sum(o["accepted"] for s in songs for o in s["offsets"]),
        "offset_cases": sum(len(s["offsets"]) for s in songs),
        "tempo_cases_accepted": sum(t["accepted"] for s in songs for t in s["tempo"]),
        "tempo_cases": sum(len(s["tempo"]) for s in songs),
        "mismatch_rejected": sum(not m["accepted"] for m in rep["mismatch"]),
        "mismatch": len(rep["mismatch"]),
        "versions_rejected": sum(not m["accepted"] for m in rep["versions"]),
        "versions": len(rep["versions"]),
        "octave_accepted": sum(s["octave"]["accepted"] for s in songs),
        "thresholds": rep["thresholds"],
    }


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["prepare"]:
        prepare()
    elif argv[:1] == ["eval"]:
        rep = evaluate(only_fit="--only-fit" in argv)
        out = resolve("USN_WORK_DIR") / "chartfit" / "report.json"
        out.write_text(json.dumps(rep, indent=1) + "\n")
        print(json.dumps(summary(rep), indent=1))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
