# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
"""Harness self-consistency on DS-DEV (ML-C23 L2, WP-M1-22): usn-eval candidate and round trip.

Candidate (`usn-eval run --candidate usn.selfcheck --split dev --form share`, KPI SP-K1..SP-K4):
the "method under test" is the song's own ground truth, unchanged or perturbed by a known amount;
per song 1.0 = every metric invariant holds in every voice, 0.0 = one does not, None = nothing to
measure. `python -m usn.selfcheck roundtrip` runs the .txt -> annotation -> .txt round trip over
DS-DEV. Both refuse DS-HO (M1-R5, KPI-G40). Results carry no text.
"""

import argparse
import json
import math
import sys
from pathlib import Path

from usn import corpus, gt, metrics, work
from usn.paths import PathError, fail_json, resolve

NAME = "harness-self-consistency"
VERSION = "1"
MODELS: list[str] = []

VLI_WINDOW_S = 20.0  # SP-K1 check only: excerpt from the first pitched note
VLI_SILENT_DB = -20.0  # a silent accompaniment must read at least this much below the mix


def _close(a: float | None, b: float, tol: float = 1e-6) -> bool:
    return a is not None and abs(a - b) <= tol


def voices(ann: dict) -> list[list[dict]]:
    """Notes per voice (metrics are defined per voice); voices without a pitched note dropped."""
    per = [[n for n in ann["notes"] if n["voice"] == v] for v in range(len(ann["voices"]))]
    return [ns for ns in per if any(n["kind"] in gt.PITCHED for n in ns)]


def _moved(notes: list[dict], dt: float = 0.0, semitones: int = 0) -> list[dict]:
    return [
        n
        | {"onset_s": n["onset_s"] + dt, "offset_s": n["offset_s"] + dt}
        | {"pitch": n["pitch"] + semitones}
        for n in notes
    ]


def check_k2(ref: list[dict]) -> bool:
    same = metrics.sp_k2_song(ref, ref)
    octave = metrics.sp_k2_song(ref, _moved(ref, semitones=12))
    third = metrics.sp_k2_song(ref, _moved(ref, semitones=3))
    return (
        _close(same["match"], 1)
        and _close(same["exact"], 1)
        and _close(same["octave_error"], 0)
        and _close(same["transposition_semitones"], 0)
        and _close(octave["match"], 1)
        and _close(octave["exact"], 0)
        and _close(octave["octave_error"], 1)
        and _close(third["match"], 0)
        and _close(third["transposition_semitones"], 3)
    )


def check_k3(ref: list[dict], bpm: float) -> bool:
    same = metrics.sp_k3_song(ref, ref, bpm, bpm)
    late = metrics.sp_k3_song(ref, _moved(ref, dt=0.01), bpm, bpm * 1.01)
    off = metrics.sp_k3_song(ref, _moved(ref, dt=0.1))
    return (
        _close(same["median_abs_onset_ms"], 0)
        and _close(same["gap_error_ms"], 0)
        and _close(same["onset_f"], 1)
        and _close(same["tempo_ratio_error"], 0)
        and _close(late["median_abs_onset_ms"], 10)
        and _close(late["gap_error_ms"], 10)
        and _close(late["onset_f"], 1)
        and _close(late["tempo_ratio_error"], 0.01)
        and off["onset_f"] < 1
    )


def check_k4(ref: list[dict]) -> bool:
    def shares(aligned):
        r = metrics.sp_k4_song(ref, aligned)
        return r["syllable_share"], r["line_share"]

    expected = ((0.0, 1, 1), (0.2, 1, 1), (0.4, 0, 1), (1.0, 0, 0))
    return all(
        _close(got[0], syl) and _close(got[1], line)
        for dt, syl, line in expected
        for got in [shares(_moved(ref, dt=dt))]
    ) and shares([None] * len(ref)) == (0, 0)


def check_k1(ref: list[dict], mix: list[float], rate: int) -> bool | None:
    """VLI of known accompaniments against the real mix: the mix itself 0 dB, the mix at half
    amplitude -6.02 dB, silence far below. None = no analysis frame."""
    same = metrics.sp_k1_vli(ref, mix, mix, rate)["vli_db"]
    if same is None:
        return None
    half = metrics.sp_k1_vli(ref, mix, [0.5 * x for x in mix], rate)["vli_db"]
    silent = metrics.sp_k1_vli(ref, mix, [0.0] * len(mix), rate)["vli_db"]
    return _close(same, 0) and _close(half, 20 * math.log10(0.5), 0.01) and silent < VLI_SILENT_DB


def _excerpt(path, ref: list[dict]) -> tuple[list[dict], list[float], int]:
    from usn import refscreen  # noqa: PLC0415  (numpy and host ffmpeg only for SP-K1)

    dec = refscreen._decode_ffmpeg(path)
    if dec is None:
        raise ValueError("audio not decodable")
    data, rate = dec
    t0 = math.floor(min(n["onset_s"] for n in ref if n["kind"] in gt.PITCHED))
    t0 = max(t0, 0)
    mix = data[t0 * rate : round((t0 + VLI_WINDOW_S) * rate)].tolist()
    inside = [n for n in ref if n["onset_s"] >= t0 and n["offset_s"] <= t0 + VLI_WINDOW_S]
    return _moved(inside, dt=-t0), mix, rate


def evaluate(song: dict, ctx: dict) -> float | None:
    if ctx["split"] != "dev":
        raise ValueError("harness self-consistency runs on DS-DEV only (M1-R5)")
    root = resolve("USN_CORPUS_DIR")
    ann = gt.derive_file(root / song["txt"])
    per = voices(ann)
    if not per:
        return None
    kpi = ctx["kpi"]
    if kpi == "SP-K2":
        ok = [check_k2(ref) for ref in per]
    elif kpi == "SP-K3":
        ok = [check_k3(ref, song["bpm"]) for ref in per]
    elif kpi == "SP-K4":
        ok = [check_k4(ref) for ref in per]
    elif kpi == "SP-K1":
        excerpt, mix, rate = _excerpt(root / song["audio"], per[0])
        res = check_k1(excerpt, mix, rate)
        if res is None:
            return None
        ok = [res]
    else:
        raise ValueError(f"no self-consistency check for {kpi}")
    return float(all(ok))


def roundtrip(split_version: str, run_id: str, manifest: Path | None = None) -> dict:
    """KPI-12 round trip on the corpus sample DS-DEV; per-song rows go to the work dir."""
    wd = resolve("USN_WORK_DIR")
    root = resolve("USN_CORPUS_DIR")
    path = corpus.SPLIT_DIR / f"split-{split_version}.json"
    sp = json.loads(path.read_text(encoding="utf-8"))
    recs, sha = corpus.load_manifest(manifest or wd / "manifests" / "corpus.jsonl")
    if sha != sp["manifest_sha256"]:
        raise ValueError("corpus manifest differs from the one the split was frozen on")
    by_id = {r["id"]: r for r in recs}
    d = work.new_run(wd, run_id, ["usn.selfcheck", "roundtrip", split_version])
    rows = []
    for sid in sp["dev_ids"]:
        res = gt.roundtrip((root / by_id[sid]["txt"]).read_bytes())
        rows.append({"id": sid} | res)
    text = "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows)
    (d / "results.jsonl").write_text(text, encoding="utf-8")
    keys = ("model_equal", "txt_stable", "reparse_equal")
    return {
        "run_id": run_id,
        "songs": len(rows),
        "lossless": sum(all(r[k] for k in keys) for r in rows),
        **{k: sum(r[k] for r in rows) for k in keys},
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m usn.selfcheck", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("roundtrip", help=".txt round trip over DS-DEV")
    r.add_argument("--split-version", required=True, metavar="vN")
    r.add_argument("--run-id", required=True)
    r.add_argument("--manifest", type=Path, help="default $USN_WORK_DIR/manifests/corpus.jsonl")
    a = ap.parse_args(argv)
    try:
        out = roundtrip(a.split_version, a.run_id, a.manifest)
    except PathError as e:
        return fail_json(e)
    except (gt.GtError, corpus.CorpusError, OSError, ValueError) as e:
        print(json.dumps({"ok": False, "error": str(e)}))
        return 1
    ok = out["lossless"] == out["songs"]
    print(json.dumps({"ok": ok, **out}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
